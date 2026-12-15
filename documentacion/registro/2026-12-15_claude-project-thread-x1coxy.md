## 2026-12-15 — P40 — La puerta 04 acepta los votos P77 del run para aut08 y aut14

**Causa.** La simulación de P40 49663927849 paraba con `P40_PUERTA_04_PENDIENTE` (aut08): la 00 de campaña 49326090287 es más nueva que la última con puerta 04 y su mapa no tiene resultados electorales (P12 no puede correr: el snapshot externo ya no se publica). P77 ya registró los votos de aut08 y aut14 sobre ese run (db91d4a7), con el cuadre marcado `sin_cuadre_oficial`.

**Cambio.** `herramientas/p40_resolver.py` 1.4.0 (opción A del propietario): un aut cuya 00 más nueva es SUCCESS, con M06 validado y sin puerta 04, se acepta si sus votos P77 son de ese run (`run_m08`, sha256 de la composición registrada en `datos/composicion/MANIFEST.json`, cuadre `ok`/`exacto`, aunque lleve `sin_cuadre_oficial`). Se publica solo el mapa con esos votos (sin M08, camino «solo el mapa» de P40); el resultado marca `votos_p77` y `sin_cuadre_oficial`. Sin votos del run, de otro run, composición sin registrar o cuadre no ok: sigue parando con `P40_PUERTA_04_PENDIENTE`. Los nac no cambian. Copia anterior en `legacy/`. Sin cambios en workflows.

**Pruebas.** `tests/test_p40_puerta04_votos_p77.py` 1.0.0 (6 casos). `test_t372_p40_equivalencia` y `test_t758_p40_votos_aut` siguen en verde. Con los datos reales, `p40_resolver territorios --territorios aut08,aut14` resuelve `49326090287:campaign-49326090287-1--01--aut08` y `…--aut14`.

**Riesgos.** El mapa se publica con votos sin cuadre oficial independiente (aut08: copia de archivo de la Junta; aut14: 2,2 % sin desglosar), como decidió el propietario.
