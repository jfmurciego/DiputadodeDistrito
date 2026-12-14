## 2026-12-14 — T-518 — Ejecuciones libres y campaña marco: menos preguntas al propietario

**Causa.** Las reglas de lanzamiento (D-52) pedían frase y ficha incluso para pruebas y lecturas sin efecto externo, y una ficha por campaña estrecha.

**Cambio.** (1) Ejecuciones libres: «Solo comprobar», ensayos en seco o sandbox, mediciones y lecturas se lanzan sin frase ni ficha, con las mismas cuentas de gasto y reintentos. (2) Campaña marco: una ficha y una frase pueden cubrir varias familias, épocas y territorios, con topes agregados. (3) Siguen pidiendo al propietario: Zenodo real, Releases públicas, R2 de producción no nombrado en la ficha y cambios en los controles. Solo documentación y skills; ni hook ni workflows.

**Autorización.** Decisión del propietario (Jesus) en el chat del proyecto el 14-12 («Si» a la propuesta del Coordinador de estos tres cambios), citada en el hilo «Activar roles y permisos». Toca los controles: el Coordinador debe comprobarla.

**Riesgos.** `guion_lanzar.py` sigue exigiendo ficha y frase para lanzar con efecto; las ejecuciones libres salen por `gh api` directo. El Operador decide si una ejecución es libre: ante la duda, pide frase.
