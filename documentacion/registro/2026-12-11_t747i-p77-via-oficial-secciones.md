## 2026-12-11 — T-747i — P77: vía oficial por secciones para aut04, aut06, aut10, aut15 y aut16

**Causa.** La reagregación oficial por secciones (PR #1514) no tenía enganche en la P77.

**Cambio.** `herramientas/reagregar_votos_aut.py` 1.0.7 → 1.0.8 (**fichero compartido**): si existe el release `fuente-<organismo>-<AAAAMM>` de la comunidad, `preparar` lo baja, lo convierte con `adaptador_oficial_autonomicas` y reagrega con `reagregacion_autonomicas_secciones.py` (procedencia oficial, mismos controles de run y cuadre). Si el release no existe (404) sigue la vía del Observatorio, sin cambios; otro fallo de bajada o un adaptador que rechaza la fuente paran. Con el MANIFEST ya oficial y sin release, AL_DIA o `VIA_NO_SOPORTADA`. Test `test_t747a_reagregar_votos_aut` 1.0.2 (+2 casos).

**Riesgos.** Hasta que el Operador suba los releases (`SUBIR_RELEASES.sh`) nada cambia en la P77. Con los releases, estas cinco pasan de secundaria a oficial en la primera P77 y cambia el aviso de la web. Sin 00 ni publicación; no probado con datos reales.
