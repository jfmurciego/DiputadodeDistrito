## 2026-11-29 — T-556 — P90: los jobs de R2 de la web declaran el entorno `publicacion`

- Causa: en P90 1.5.4 los jobs `publicar_web`, `pruebas_web` y `limpiar_pruebas` leen R2_SITIO_*/R2_WEB_* (y sus buckets) sin declarar
  entorno; el propietario los puso en el entorno `publicacion`, y los secretos y variables de un entorno solo llegan a los jobs que lo
  declaran (lección de T-510, #1042). Es el riesgo que dejó anotado T-510.
- Cambio (P90 1.5.6, copia de la 1.5.5 de T-553 en `legacy/workflows/p90-automatico_v1.5.5_20261130.yml`): `environment: publicacion` en
  `publicar_web` y `limpiar_pruebas`, nada más. `pruebas_web` corre en las PR y sigue sin entorno (D-232, opción A del propietario): con
  `publicacion` falló en esta PR con «Branch "refs/pull/1072/merge" is not allowed to deploy to publicacion due to environment protection
  rules». Sus secretos son solo los de pruebas, que deben estar en el REPOSITORIO (no en un entorno): `R2_PRUEBAS_ACCESS_KEY_ID`,
  `R2_PRUEBAS_SECRET_ACCESS_KEY` y `R2_ACCOUNT_ID` (variable o secreto), más la variable `R2_PRUEBAS_BUCKET`.
- Pruebas: `tests/test_t556_p90_entorno_publicacion.py` (todo job de P90 que nombra R2_SITIO_*/R2_WEB_* declara `publicacion`, salvo
  `pruebas_web`, que va sin entorno y solo con secretos de pruebas; deshecho T-556 con `tests/_t556.py`, P90 es igual a la 1.5.5 congelada en
  `tests/fixtures/t556_workflows/` con sha256; controles negativos). `test_t379_2a` encadena `_t556.deshacer`. `test_t553` en verde.
- Riesgos: en `pruebas_web`, R2_WEB_BUCKET/R2_SITIO_BUCKET (si solo están en el entorno) llegan vacíos: la comprobación de que el bucket de
  pruebas no es uno ajeno se queda con R2_BUCKET. Cada ejecución de `publicar_web` y `limpiar_pruebas` deja un despliegue en el entorno.
