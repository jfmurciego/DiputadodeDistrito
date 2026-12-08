## 2026-12-08 — T-770 — El job de documentación de una PR de solo documentación reparte en 3 grupos y cabe en sus 15 minutos

**Causa.** PR #1463 (run 48133564251): `documentacion (2)` (84 módulos) superó los 15 min en dos intentos y `pruebas` quedó rojo. Medido con las marcas de tiempo de los logs: los pesos de `pruebas/tests/tiempos_ci.json` daban 589 s / 588 s (reparto «equilibrado»), pero lo real fue 645 s (grupo 1) y 866 s (grupo 2). Siete módulos tenían peso obsoleto: `test_t698_habilitacion_campana` 141→305 s, `test_t716_resolver_catalogo_campana` 70→160 s, `test_pre_m04_evidence_pipeline` 156→178 s, `test_t683_espejo_ogc` 66→101 s, `test_gestor_campana_nacional` 55→87 s, `test_t754_huellas_nombre_logico` 62→78 s y `test_ensayo_03_t332` 285→220 s (los pesos venían de un run de 6 grupos con otra carga; algunos módulos caen a la red del INE por falta de pieza en el espejo). Ningún módulo carecía de peso.

**Cambio.** (1) Siete pesos corregidos a mano, sin reordenar. (2) P90 1.13.0: el job `documentacion` pasa a 3 grupos (`doc_grupo_3`, matriz [1, 2, 3]); con los pesos reales el reparto estimado es 513 / 498 / 500 s (antes 645 / 866 con 2 grupos). Capa `_t770` (la primera en `_t583.deshacer`) y `test_t583` 1.0.2 leen los tres grupos. Sin tocar `repartir_tests.py` ni quitar tests ni estrechar `LECTORES_DOC`.

**Por qué 168 módulos.** `LECTORES_DOC` casa cualquier test que cite `docs/`, `documentacion/`, `CLAUDE.md` o `.claude`: ~147 ficheros leen la documentación y, con los ayudantes, entran 159; es ancho a propósito (cobertura). Estrecharlo reduce cobertura: decisión del propietario, no se hace aquí.

**Pruebas.** `test_t770_documentacion_tres_grupos` (matriz, pesos medidos, reparto de los lentos ≤ 600 s y control negativo con 2 grupos), `test_t583`, `test_t366`, `test_t379_2a`, `test_t556`, `test_t766`, `test_t706`. Esta PR toca ficheros no-docs: no ejercita el job; comprobado con el reparto real en local (`grupos_documentacion` sobre los lectores reales).

**Riesgos.** Los pesos corregidos también afectan al reparto en 6 grupos de la suite completa (más fiel a lo medido). Efectos en 00/huellas: ninguno.
