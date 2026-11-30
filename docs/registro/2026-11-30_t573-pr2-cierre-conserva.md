## 2026-11-30 — T-573 — La ejecución completa guarda en R2 la copia durable del producto territorial

- **Causa.** Hasta ahora nada guardaba el producto territorial completo ni su auditoría fuera de Actions, que los borra a
  los 14 días. Pasado ese plazo, una reutilización o una carga de resultados posterior obligaba a regenerarlo todo (diseño #1078).
- **Cambio (PR-2 de 3; incluye la PR-1, #1103).** `ejecucion-completa-proyecto.yml` 1.12.0 añade el job «Conservar copia
  durable del producto territorial». Se ejecuta tras «02 Generar» y la puerta de validación 02 → 03 cuando esta da `VALIDADO`,
  y nunca en las PR. Usa el entorno `publicacion` con permisos `contents: read` y `actions: read`, un checkout con
  `persist-credentials: false` y Python 3.13. `conservar` solo usa la biblioteca estándar y el repositorio, y R2 va por la
  CLI `aws` del runner, como en P71: si esa CLI falta, falla con `CONSERVAR_SIN_AWS_CLI`. Antes de subir comprueba las
  claves de R2: si falta alguna, falla con `CONSERVAR_SIN_CLAVES_R2`, en vez de terminar sin haber subido nada. Después
  ejecuta `almacen_m06_r2.py conservar` sobre el producto territorial y la auditoría de la propia ejecución. Los nombres se le
  pasan por variables de entorno, no se interpolan en el script. Ningún otro job cambia de condiciones ni de dependencias.
- **Pruebas.** `tests/test_t573_cierre_conserva.py` (7; ejecuta de verdad los bloques `run:` con `bash -eo pipefail`, con `aws` y
  `python` falsos: rc 0 con las variables y `CONSERVAR_SIN_CLAVES_R2` con cualquiera vacía): falla si desaparece el job, si cambia de qué depende o su
  condición, si pierde el entorno, los permisos o la comprobación de claves, o si la llamada cambia de artefactos o deja de
  coincidir con los nombres que certifica la puerta. En verde también `test_t553_permisos_workflows`, `test_t573_estado_m06_r2`,
  `test_t529_mapa_almacenamiento` y los 50 módulos de tests que leen este workflow. Los 5 que no pasan en local son
  imports de geopandas, pyproj, shapely u ortools, que faltan en el entorno. `test_ejecucion_completa` 1.0.7 incluye el job
  nuevo en la lista, y `test_t379_2a_entorno_registro` lo quita con `tests/_t573.py` antes de comparar con la copia congelada.
- **Riesgos.** Cada ejecución completa que genera tarda más (≈ 100 MB de bajada y subida; sin medir). Necesita las claves de
  R2 en el entorno `publicacion`: si no están, la ejecución sale en rojo después de la puerta, aunque la cadena siga. Se
  fusiona entre olas, no a mitad de campaña.
