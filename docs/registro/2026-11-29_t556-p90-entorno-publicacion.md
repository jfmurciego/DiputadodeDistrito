## 2026-11-29 — T-556 — P90: los jobs de R2 de la web declaran el entorno `publicacion`

- Causa: en P90 1.5.4 los jobs `publicar_web`, `pruebas_web` y `limpiar_pruebas` leen R2_SITIO_*/R2_WEB_* (y sus buckets) sin declarar
  entorno; el propietario los puso en el entorno `publicacion`, y los secretos y variables de un entorno solo llegan a los jobs que lo
  declaran (lección de T-510, #1042). Es el riesgo que dejó anotado T-510.
- Cambio (P90 1.5.5, copia de la 1.5.4 en `legacy/workflows/p90-automatico_v1.5.4_20261126.yml`): `environment: publicacion` en esos tres
  jobs, nada más (sin mover pasos ni cambiar condiciones, permisos, concurrencia o secretos).
- Pruebas: `tests/test_t556_p90_entorno_publicacion.py` (todo job de P90 que nombra R2_SITIO_*/R2_WEB_* declara `publicacion` y son esos
  tres; deshecho T-556 con `tests/_t556.py`, P90 es igual a la 1.5.4 congelada en `tests/fixtures/t556_workflows/` con sha256; controles negativos). `test_t379_2a` encadena `_t556.deshacer`
  para comparar con la 1.4.0 congelada. Tests de workflows de P90 en verde en local.
- Riesgos: `pruebas_web` corre en las PR y `publicacion` ya está limitado: en la PR #1072 el job falla con «Branch "refs/pull/1072/merge" is
  not allowed to deploy to publicacion due to environment protection rules». Con este cambio, `pruebas_web` sale en rojo en cada PR de una rama
  del repositorio que toque `visor/v4/` o no (no entra en `pruebas`, no bloquea la fusión). Decisión pendiente del propietario: quitar el
  entorno de `pruebas_web` (sus claves son R2_PRUEBAS_*; los buckets de web/sitio solo sirven para rechazar choques) o abrir el entorno a las
  PR (debilita la protección de R2_SITIO_*). Cada ejecución de los tres jobs deja un despliegue en el entorno.
