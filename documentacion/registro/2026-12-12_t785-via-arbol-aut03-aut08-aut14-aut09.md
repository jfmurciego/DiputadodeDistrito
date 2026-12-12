## 2026-12-12 — T-785 — P77: vías de aut03, aut08, aut14 (árbol) y aut09 (Generalitat)

**Causa.** La P77 solo regeneraba comunidades oficiales con vía propia (aut12, aut18, aut19); aut03, aut09 y aut14 daban `VIA_NO_SOPORTADA` salvo AL_DIA, y aut08 (procedencia `archivo`) caía por la vía del Observatorio y habría pasado a `secundaria`. Los MANIFEST de aut03, aut08 y aut14 se habían compuesto a mano en varios pasos.

**Cambio.**
- `herramientas/adaptadores_arbol_autonomicas.py` 1.0.0 (nuevo): una función por comunidad que ejecuta el adaptador (SADEI, copia archivada de la Junta, CREM) sobre su fuente versionada, reparte con `doble_vuelta_votos_aut` y escribe el MANIFEST con `procedencia`, total oficial y excepción del CERA de Asturias (decisión del 05-12). Reproduce byte a byte `aut_partidos.csv` y MANIFEST publicados de las tres.
- `herramientas/reagregar_votos_aut.py` 1.0.8 → 1.0.9 (**fichero compartido**): `ARBOL` suma aut03, aut08 y aut14 (aut08 con procedencia `archivo`); `OFICIALES` suma aut09 con `reagregacion_autonomicas_gencat.py` (mismos argumentos que aut12).
- Tests: `test_t785_arbol_autonomicas` 1.0.0 (nuevo), `test_t747a_reagregar_votos_aut` 1.0.3.

**Hallazgo (no cambiado).** Con las reglas de hoy (`evaluar_eleccion`, D-17/D-274) el MANIFEST de comunidad de aut08 y aut14 no pasa: sin total oficial independiente y, en aut14, 14.715 votos (2,2 %) sin desglosar. Por eso no se escribe, igual que lo publicado. Decidirlo es del propietario/Planificador.

**Pendiente.** aut11 (Extremadura): sin fuente (credenciales de prensa, D-257 b); no hay adaptador. aut09 no se ha ejecutado de verdad (descarga de la Generalitat y R2: lo hace el Operador). Sin 00 ni publicación.
